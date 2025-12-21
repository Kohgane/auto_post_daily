import os
import re
import subprocess
from pathlib import Path
from typing import List

# Video config
W = 720
H = 1280
DURATION = 18.0  # seconds
FPS = 30
BG_COLOR = "black"

# Fonts
FALLBACK_FONT = "Noto Sans CJK KR"  # fontconfig가 대체 폰트를 찾아줍니다
FONTS_DIR = "/usr/share/fonts"      # libass가 폰트를 찾을 경로

def extract_headlines(html_path: Path, max_items: int = 5) -> List[str]:
    texts: List[str] = []
    if html_path.is_file():
        html = html_path.read_text(encoding="utf-8", errors="ignore")
        # 아주 단순한 추출: 헤더/리스트/문단에서 텍스트
        for tag in ["h1", "h2", "h3", "li", "p", "title"]:
            for m in re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", html, flags=re.I | re.S):
                t = re.sub("<[^>]+>", "", m)
                t = re.sub(r"\s+", " ", t).strip()
                if t and 6 <= len(t) <= 120:
                    texts.append(t)
        # 중복 제거
        seen = set()
        deduped = []
        for t in texts:
            if t not in seen:
                seen.add(t)
                deduped.append(t)
        texts = deduped[:max_items]
    if not texts:
        texts = [
            "오늘의 주요 소식 요약",
            "자동 생성된 쇼츠의 콘텐츠 테스트",
            "텍스트 오버레이와 내레이션 포함",
            "업로드/URL/검증/알림 전부 통과!",
            "좋아요와 구독 부탁드립니다 😊",
        ][:max_items]
    return texts

def format_ass_time(t: float) -> str:
    # ASS 시간은 h:mm:ss.cs(센티초) 형식
    if t < 0: t = 0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def build_ass(headlines: List[str], ass_path: Path, font_name: str = FALLBACK_FONT):
    """
    상단 중앙 정렬(Alignment=8), 페이드 인/아웃(\fad), 각 항목은 연속해서 시간 배치
    """
    per = max(3.0, min(5.0, DURATION / max(1, len(headlines))))  # 한 항목당 표시 시간
    fade_ms = 500
    margin_v = 160  # 상단에서 아래로 여백

    header = [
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
        # 색상은 BGR&Alpha, Alignment=8(Top-Center), Outline=3, Shadow=0
        f"Style: Default,{font_name},48,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,3,0,8,10,10,{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    lines = []
    t = 0.0
    for i, text in enumerate(headlines, 1):
        start = t + 0.2
        end = start + (per - 0.4)
        if end > DURATION:
            end = DURATION
        s = format_ass_time(start)
        e = format_ass_time(end)
        # 페이드 태그 + 상단 중앙 정렬은 스타일에서 처리, 줄바꿈은 \N
        safe = text.replace("\n", r"\N")
        dialogue = f"Dialogue: 0,{s},{e},Default,,0,0,0,,{{\\fad({fade_ms},{fade_ms})}}{safe}"
        lines.append(dialogue)
        t += per

    ass = "\n".join(header + lines) + "\n"
    ass_path.write_text(ass, encoding="utf-8")
    print("[ASS] overlay written:", ass_path)

def build_narration(headlines: List[str], out_audio: Path):
    # gTTS 있으면 한국어 내레이션, 없으면 무음 폴백
    try:
        from gtts import gTTS
        text = " ".join(headlines)
        tts = gTTS(text=text, lang="ko")
        tmp_mp3 = out_audio.with_suffix(".tmp.mp3")
        tts.save(str(tmp_mp3))
        subprocess.run([
            "ffmpeg", "-y",
            "-i", str(tmp_mp3),
            "-t", str(DURATION),
            "-af", "apad=pad_dur=10",
            "-c:a", "aac", "-b:a", "128k",
            str(out_audio)
        ], check=True)
        tmp_mp3.unlink(missing_ok=True)
        print("[TTS] narration built:", out_audio)
    except Exception as e:
        print("[TTS] gTTS unavailable, fallback to silent audio:", e)
        subprocess.run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", str(DURATION),
            "-c:a", "aac", "-b:a", "128k",
            str(out_audio)
        ], check=True)

def main():
    os.makedirs("out", exist_ok=True)
    os.makedirs("artifacts", exist_ok=True)

    # 1) 헤드라인 추출
    html_path = Path("out/today-s-news.html")
    headlines = extract_headlines(html_path, max_items=5)
    Path("artifacts/headlines.txt").write_text("\n".join(headlines), encoding="utf-8")

    # 2) 내레이션 생성
    audio_path = Path("artifacts/narration.mp3")
    build_narration(headlines, audio_path)

    # 3) ASS 자막 생성
    ass_path = Path("artifacts/overlay.ass")
    build_ass(headlines, ass_path)

    # 4) FFmpeg 합성: 배경 + 오디오 + ASS 오버레이
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c={BG_COLOR}:s={W}x{H}:d={DURATION}",
        "-i", str(audio_path),
        "-vf", f"ass={ass_path}:fontsdir={FONTS_DIR}",
        "-shortest",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k",
        "out/video.mp4"
    ]
    subprocess.run(cmd, check=True)
    print("[GEN] video built: out/video.mp4")
    for i, h in enumerate(headlines, 1):
        print(f"[GEN] {i}. {h}")

if __name__ == "__main__":
    main()
