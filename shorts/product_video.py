import json
import os
import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any

W, H = 720, 1280
FPS = 30

FONTS_DIR = "/usr/share/fonts"
FONT_NAME = "Noto Sans CJK KR"

def read_product(path: Path) -> Dict[str, Any]:
    data = {
        "name": "추천 제품",
        "tagline": "AI 쇼츠 자동 생성",
        "features": ["특징 A", "특징 B", "특징 C"],
        "price": "",
        "cta_text": "지금 확인하기",
        "cta_url": "",
        "image_urls": []
    }
    if path.is_file():
        with path.open("r", encoding="utf-8") as f:
            obj = json.load(f)
        data.update(obj)
    return data

def download_images(urls: List[str], out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: List[Path] = []
    import requests
    for i, u in enumerate(urls, 1):
        try:
            r = requests.get(u, timeout=15)
            r.raise_for_status()
            ext = ".jpg"
            if "image/png" in r.headers.get("Content-Type", "") or u.lower().endswith(".png"):
                ext = ".png"
            p = out_dir / f"img{i}{ext}"
            p.write_bytes(r.content)
            saved.append(p)
        except Exception as e:
            print("[IMG] download failed:", u, e)
    return saved

def ass_header(font: str, margin_v: int = 120) -> str:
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
        f"Style: Title,{font},64,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,4,0,8,10,10,{margin_v},1",
        f"Style: Sub,{font},40,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,3,0,2,10,10,80,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

def t(tsec: float) -> str:
    h = int(tsec // 3600); m = int((tsec % 3600) // 60); s = int(tsec % 60); cs = int(round((tsec - int(tsec))*100))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def build_ass_intro(name: str, tagline: str, dur: float, path: Path):
    header = ass_header(FONT_NAME, margin_v=160)
    dlg = []
    s = t(0.2); e = t(dur-0.2)
    name_safe = name.replace("{","(").replace("}",")")
    tag_safe = tagline.replace("{","(").replace("}",")")
    dlg.append(f"Dialogue: 0,{s},{e},Title,,0,0,0,,{{\\fad(500,500)}}{name_safe}")
    dlg.append(f"Dialogue: 0,{t(0.7)},{e},Sub,,0,0,0,,{{\\fad(500,500)}}{tag_safe}")
    path.write_text(header+"\n"+"\n".join(dlg)+"\n", encoding="utf-8")

def build_ass_features(features: List[str], dur: float, path: Path):
    header = ass_header(FONT_NAME, margin_v=110)
    per = max(2.5, min(4.0, dur/max(1,len(features))))
    fade = 400
    y_base = 220
    dlg = []
    t0 = 0.3
    for i, f in enumerate(features, 1):
        s = t(t0 + i*per - per)
        e = t(t0 + i*per - 0.2)
        safe = f.replace("\n", r"\N").replace("{","(").replace("}",")")
        # 상단 중앙: Title 스타일
        dlg.append(f"Dialogue: 0,{s},{e},Title,,0,0,0,,{{\\fad({fade},{fade})}}{safe}")
    path.write_text(header+"\n"+"\n".join(dlg)+"\n", encoding="utf-8")

def build_ass_price(price: str, cta_text: str, cta_url: str, dur: float, path: Path):
    header = ass_header(FONT_NAME, margin_v=160)
    s = t(0.2); e = t(dur-0.2)
    price_safe = (price or "지금 혜택가").replace("{","(").replace("}",")")
    cta_safe = (cta_text or "지금 확인하기").replace("{","(").replace("}",")")
    url_safe = (cta_url or "").replace("{","(").replace("}",")")
    dlg = []
    dlg.append(f"Dialogue: 0,{s},{e},Title,,0,0,0,,{{\\fad(400,400)}}{price_safe}")
    dlg.append(f"Dialogue: 0,{t(0.7)},{e},Sub,,0,0,0,,{{\\fad(400,400)}}{cta_safe}")
    if url_safe:
        dlg.append(f"Dialogue: 0,{t(1.2)},{e},Sub,,0,0,0,,{{\\fad(400,400)}}{url_safe}")
    path.write_text(header+"\n"+"\n".join(dlg)+"\n", encoding="utf-8")

def build_tts(product: Dict[str,Any], total_dur: float, out_m4a: Path):
    text_parts = [product.get("name",""), product.get("tagline","")]
    text_parts += product.get("features",[])
    if product.get("price"): text_parts.append(f"가격 {product['price']}")
    if product.get("cta_text"): text_parts.append(product["cta_text"])
    full_text = ". ".join([p for p in text_parts if p]) or "추천 제품 안내입니다."
    try:
        from gtts import gTTS
        tmp = out_m4a.with_suffix(".tmp.mp3")
        gTTS(text=full_text, lang="ko").save(str(tmp))
        subprocess.run(["ffmpeg","-y","-i",str(tmp),"-t",str(total_dur),"-af","apad=pad_dur=10","-c:a","aac","-b:a","128k","-vn",str(out_m4a)], check=True)
        tmp.unlink(missing_ok=True)
        print("[TTS] narration:", out_m4a)
    except Exception as e:
        print("[TTS] fallback silent:", e)
        subprocess.run(["ffmpeg","-y","-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-t",str(total_dur),"-c:a","aac","-b:a","128k","-vn",str(out_m4a)], check=True)

def build_scene_intro(ass: Path, dur: float, out_mp4: Path):
    subprocess.run([
        "ffmpeg","-y","-f","lavfi","-i",f"color=c=black:s={W}x{H}:d={dur}",
        "-vf",f"ass={ass}:fontsdir={FONTS_DIR}",
        "-r",str(FPS),"-pix_fmt","yuv420p","-c:v","libx264","-an",str(out_mp4)
    ], check=True)

def build_scene_image(image: Path, ass: Path, dur: float, out_mp4: Path):
    # 이미지에 Ken Burns 줌/팬
    subprocess.run([
        "ffmpeg","-y","-loop","1","-t",str(dur),"-i",str(image),
        "-vf",f"scale={W}:{H},zoompan=z='min(zoom+0.002,1.20)':d={int(FPS*dur)}:s={W}x{H},ass={ass}:fontsdir={FONTS_DIR}",
        "-r",str(FPS),"-pix_fmt","yuv420p","-c:v","libx264","-an",str(out_mp4)
    ], check=True)

def build_scene_features(ass: Path, dur: float, out_mp4: Path, image: Path|None):
    if image and image.is_file():
        build_scene_image(image, ass, dur, out_mp4)
    else:
        build_scene_intro(ass, dur, out_mp4)

def concat_clips(clips: List[Path], audio: Path, out_mp4: Path):
    lst = out_mp4.parent / "concat.txt"
    with lst.open("w", encoding="utf-8") as f:
        for c in clips:
            f.write(f"file '{c.as_posix()}'\n")
    subprocess.run([
        "ffmpeg","-y","-f","concat","-safe","0","-i",str(lst),
        "-i",str(audio),"-shortest",
        "-c:v","libx264","-pix_fmt","yuv420p","-r",str(FPS),
        "-c:a","aac","-b:a","128k",
        str(out_mp4)
    ], check=True)

def main():
    os.makedirs("out", exist_ok=True)
    os.makedirs("artifacts", exist_ok=True)

    product = read_product(Path("out/product.json"))
    images = download_images(product.get("image_urls",[]), Path("out/assets"))

    # 장면 구성
    intro_dur = 3.0
    hero_dur = 5.0
    feat_dur = max(6.0, min(10.0, 2.0 * max(3, len(product.get("features",[])))))  # 특징 개수에 비례
    price_dur = 4.0
    total = intro_dur + hero_dur + feat_dur + price_dur

    # ASS 생성
    ass_intro = Path("artifacts/intro.ass"); build_ass_intro(product["name"], product["tagline"], intro_dur, ass_intro)
    ass_feat = Path("artifacts/features.ass"); build_ass_features(product.get("features",[]), feat_dur, ass_feat)
    ass_price = Path("artifacts/price.ass"); build_ass_price(product.get("price",""), product.get("cta_text",""), product.get("cta_url",""), price_dur, ass_price)

    # 오디오(TTS)
    audio = Path("artifacts/narration.m4a"); build_tts(product, total, audio)

    # 장면 비디오 클립
    clips: List[Path] = []
    clip_intro = Path("artifacts/clip_intro.mp4"); build_scene_intro(ass_intro, intro_dur, clip_intro); clips.append(clip_intro)

    hero_img = images[0] if images else None
    clip_hero = Path("artifacts/clip_hero.mp4")
    if hero_img: build_scene_image(hero_img, ass_intro, hero_dur, clip_hero)
    else: build_scene_intro(ass_intro, hero_dur, clip_hero)
    clips.append(clip_hero)

    feat_img = (images[1] if len(images) > 1 else hero_img)
    clip_feat = Path("artifacts/clip_feat.mp4"); build_scene_features(ass_feat, feat_dur, clip_feat, feat_img); clips.append(clip_feat)

    price_img = (images[2] if len(images) > 2 else None)
    clip_price = Path("artifacts/clip_price.mp4"); build_scene_features(ass_price, price_dur, clip_price, price_img); clips.append(clip_price)

    # 최종 합성
    out = Path("out/video.mp4")
    concat_clips(clips, audio, out)
    print("[PRODUCT] video built:", out)

if __name__ == "__main__":
    main()
