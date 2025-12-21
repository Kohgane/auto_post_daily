import sys
import traceback


def main():
    print("[SHORTS] daily pipeline start")
    # TODO: 실제 파이프라인 연결 (products -> script_generator -> tts_engine -> video_renderer -> youtube_uploader)
    # 예:
    # from .pipeline import run_daily_pipeline
    # run_daily_pipeline()
    print("[SHORTS] daily pipeline done")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("[SHORTS] ERROR:", e)
        traceback.print_exc()
        sys.exit(1)
