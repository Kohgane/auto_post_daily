import os
import re
import subprocess
from pathlib import Path
from typing import List

# Config
W = 720
H = 1280
DURATION = 18  # seconds
FPS = 30
BG_COLOR = "black"
FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKJP-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttf",
]
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"

def find_font() -> str:
    for f in FONT_CANDIDATES:
        if os.path.isfile(f):
            return f
    # Fallback to system sans
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def extract_headlines(html_path: Path, max_items: int = 5) -> List[str]:
    text_lines: List[str] = []
    if html_path.is_file():
        html = html_path.read_text(encoding="utf-8", errors="ignore")
        # crude extract: titles in <h1>, <h2>, <h3>, list items
        for tag in ["h1", "h2", "h3", "li", "p"]:
            for m in re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", html, flags=re.I | re.S):
                t = re.sub("<[^>]+>", "", m)
                t = re.sub(r"\s+", " ", t).strip()
                if t and 6 <= len(t) <= 120:
                    text_lines.append(t)
        # dedupe
        seen = set()
        deduped = []
        for t in text_lines:
            if t not in seen:
                seen.add(t)
                deduped.append(t)
        text_lines = deduped[:max_items]
    if not text_lines:
        text_lines = [
            "오늘의 주요 소식 요약",
            "자동 생성된 쇼츠 데모입니다.",
            "콘텐츠 파이프라인 정상 작동 확인!",
            "업로드/URL/검증/알림 전 단계 OK",
            "좋아요와 구독 부탁드립니다 😊",
        ][:max_items]
    return text_lines

def build_narration(headlines: List[str], out_audio: Path):
    try:
        from gtts import gTTS
    except Exception:
        # no TTS, fallback to silent audio
        subprocess.run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(DURATION),
            "-c:a", "aac", "-b:a", "128k",
            str(out_audio)
        ], check=True)
        return
    text = " ".join(headlines)
    tts = gTTS(text=text, lang="ko")
    tmp_mp3 = out_audio.with_suffix(".tmp.mp3")
    tts.save(str(tmp_mp3))
    # pad/crop to match DURATION
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(tmp_mp3),
        "-t", str(DURATION),
        "-af", "apad=pad_dur=10",
        "-c:a", "aac", "-b:a", "128k",
        str(out_audio)
    ], check=True)
    tmp_mp3.unlink(missing_ok=True)

def build_ffmpeg_overlay(headlines: List[str], fontfile: str) -> List[str]:
    # Each headline shows for 3.5s with 0.5s fade-in/out
    per = DURATION / max(1, len(headlines))
    per = max(3.0, min(5.0, per))  # clamp
    cmds = []
    t0 = 0.5
    for i, line in enumerate(headlines):
        start = t0 + i * per
        end = start + (per - 1.0)  # keep 0.5s fade out
        draw = (
            f"drawtext=fontfile='{fontfile}':text='{line.replace(':','\\:').replace(\"'\",\"\\\\'\")}':"
            f"x=(w-text_w)/2:y=h*0.18+{i%3}*80:"
            f"fontsize=48:fontcolor=white:bordercolor=black:borderw=3:"
            f"alpha='if(between(t,{start},{start+0.5}), (t-{start})/0.5, "
            f"if(between(t,{start+0.5},{end}), 1, "
            f"if(between(t,{end},{end+0.5}), 1-((t-{end})/0.5), 0)))'"
        )
        cmds.append(draw)
    # Footer
    footer = (
        f"drawtext=fontfile='{fontfile}':text='오늘의 쇼츠 · 자동 생성':"
        f"x=(w-text_w)/2:y=h*0.85:fontsize=34:fontcolor=white@0.85:bordercolor=black:borderw=2:"
        f"alpha='if(lt(t,0.3), t/0.3, 0.85)'"
    )
    cmds.append(footer)
    return cmds

def main():
    os.makedirs("out", exist_ok=True)
    os.makedirs("artifacts", exist_ok=True)
    html_path = Path("out/today-s-news.html")
    fontfile = find_font()
    headlines = extract_headlines(html_path, max_items=5)
    Path("artifacts/headlines.txt").write_text("\n".join(headlines), encoding="utf-8")

    audio_path = Path("artifacts/narration.mp3")
    build_narration(headlines, audio_path)

    overlay_cmds = build_ffmpeg_overlay(headlines, fontfile)
    filter_complex = ",".join(overlay_cmds)

    # Build video
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c={BG_COLOR}:s={W}x{H}:d={DURATION}",
        "-i", str(audio_path),
        "-filter_complex", filter_complex,
        "-shortest",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k",
        "out/video.mp4"
    ]
    subprocess.run(cmd, check=True)
    print("[GEN] video built: out/video.mp4")
    print("[GEN] headlines:")
    for i, h in enumerate(headlines, 1):
        print(f"  {i}. {h}")

if __name__ == "__main__":
    main()
