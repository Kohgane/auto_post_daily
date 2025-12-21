import os
import sys
import traceback


def save_video_id(video_id: str):
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/video_id.txt", "w", encoding="utf-8") as f:
        f.write(video_id.strip())


def main():
    print("[SHORTS] daily pipeline start")

    render_output_path = "out/video.mp4"  # 실제 렌더링 결과 경로로 교체
    if not os.path.isfile(render_output_path):
        raise FileNotFoundError(f"Rendered video not found: {render_output_path}")

    try:
        from .youtube_uploader import upload_video
    except Exception as e:
        print("[SHORTS] youtube_uploader import error:", e)
        raise

    title = "오늘의 쇼츠"
    description = "제휴 고지 포함 ..."
    privacy = os.getenv("YOUTUBE_PRIVACY", "unlisted")

    video_id = upload_video(file_path=render_output_path, title=title, description=description, privacy=privacy)
    if not video_id:
        raise RuntimeError("Uploader returned empty video_id")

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
