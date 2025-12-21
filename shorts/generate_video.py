import os
from gtts import gTTS
from moviepy.editor import ColorClip, CompositeVideoClip, AudioFileClip

OUT_DIR = "out"
OUT_PATH = os.path.join(OUT_DIR, "video.mp4")


def ensure_out_dir():
    os.makedirs(OUT_DIR, exist_ok=True)


def generate_tts(text: str, path: str):
    tts = gTTS(text=text, lang="ko")
    tts.save(path)


def generate_video():
    ensure_out_dir()

    # 1) 음성 생성
    audio_path = os.path.join(OUT_DIR, "audio.mp3")
    script = "오늘의 쇼츠 테스트 영상입니다. 자동 생성되었습니다."
    generate_tts(script, audio_path)

    audio = AudioFileClip(audio_path)
    duration = max(12, int(audio.duration))  # 최소 12초

    # 2) 배경(단색) + 오디오만, TextClip 의존 제거로 안정성↑
    bg = ColorClip(size=(720, 1280), color=(15, 15, 15)).set_duration(duration)
    video = CompositeVideoClip([bg]).set_audio(audio)
    video.write_videofile(OUT_PATH, fps=24, audio_codec="aac", codec="libx264", preset="medium")

    print(f"[GEN] Generated video at {OUT_PATH}")


if __name__ == "__main__":
    generate_video()
