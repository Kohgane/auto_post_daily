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
        for tag in ["h1", "h2", "h3", "li", "p", "title"]:
            for m in re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", html, flags=re.I | re.S):
                t = re.sub("<[^>]+>", "", m)
                t = re.sub(r"\s+", " ", t).strip()
                if t and 6 <= len(t) <= 120:
                    texts.append(t)
        # dedupe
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
    per = max(3.0, min(5.0, DURATION / max(1, len(headlines))))  # 한 항목당 표시 시간
    fade_ms = 500
    margin_v = 160  # 상단 여백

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
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{font_name},60,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,1,1,1,3,4,20,20,20,1"
    ]

    events = []
    for i, headline in enumerate(headlines):
        start = format_ass_time(i * per)
        end = format_ass_time(i * per + per - fade_ms / 1000.0)
        events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{headline}")

    subs = "\n".join(header + ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"] + events)
    ass_path.write_text(subs, encoding="utf-8")

# Additional functions or logic, if required, can be appended here
