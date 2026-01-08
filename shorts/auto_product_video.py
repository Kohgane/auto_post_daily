import os
import subprocess
from pathlib import Path
from typing import List

# Render config
W, H, FPS = 720, 1280, 30
FONTS_DIR = "/usr/share/fonts"
FONT = "Noto Sans CJK KR"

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
