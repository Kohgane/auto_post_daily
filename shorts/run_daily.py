import os
import sys
import traceback

def save_video_id(video_id: str):
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/video_id.txt", "w", encoding="utf-8") as f:
        f.write(video_id.strip())

def _load_uploader():
    # 1) 권장: 모듈 실행(-m) 시 정상
    try:
        from .youtube_uploader import upload_video  # type: ignore
        return upload_video
    except Exception as e1:
        # 2) 파일 실행 컨텍스트 폴백: 같은 디렉터리에서 직접 로딩
        here = os.path.dirname(os.path.abspath(__file__))
        yp = os.path.join(here, "youtube_uploader.py")
        if os.path.isfile(yp):
            import importlib.util
            spec = importlib.util.spec_from_file_location("youtube_uploader", yp)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # type: ignore
            return getattr(mod, "upload_video")
        print("[SHORTS] uploader import error:", e1)
        raise

def main():
    print("[SHORTS] daily pipeline start")

    render_output_path = "out/video.mp4"
    if not os.path.isfile(render_output_path):
        raise FileNotFoundError(f"Rendered video not found: {render_output_path}")

    upload_video = _load_uploader()

    title = "오늘의 쇼츠 (자동 생성)"
    description = "테스트 업로드 - 자동 생성된 영상입니다."
    privacy = os.getenv("YOUTUBE_PRIVACY", "unlisted")

    video_id = upload_video(file_path=render_output_path, title=title, description=description, privacy=privacy)
    if not video_id:
        raise RuntimeError("YouTube upload did not return a video ID")

    save_video_id(video_id)
    print(f"[SHORTS] Uploaded video_id: {video_id}")
    print("[SHORTS] daily pipeline done")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("[SHORTS] ERROR:", e)
        traceback.print_exc()
        sys.exit(1)
