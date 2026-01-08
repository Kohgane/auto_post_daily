import os
import sys
import traceback

def save_video_id(video_id: str):
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/video_id.txt", "w", encoding="utf-8") as f:
        f.write(video_id.strip())

def save_upload_status(status: str, error_msg: str = ""):
    """Save upload status for workflow tracking"""
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/upload_status.txt", "w", encoding="utf-8") as f:
        f.write(f"{status}\n")
        if error_msg:
            f.write(f"{error_msg}\n")

def increment_failure_counter():
    """Track the number of upload failures"""
    counter_file = "artifacts/upload_failure_count.txt"
    os.makedirs("artifacts", exist_ok=True)
    
    # Read existing count
    count = 0
    if os.path.isfile(counter_file):
        try:
            with open(counter_file, "r", encoding="utf-8") as f:
                count = int(f.read().strip())
        except (ValueError, IOError):
            count = 0
    
    # Increment and save
    count += 1
    with open(counter_file, "w", encoding="utf-8") as f:
        f.write(str(count))
    
    print(f"[SHORTS] Upload failure count: {count}")
    return count

def _load_uploader():
    """Load uploader module dynamically"""
    try:
        from .youtube_uploader import upload_video
        print("[SHORTS] Loaded uploader via relative import")
        return upload_video
    except Exception as e1:
        print(f"[SHORTS] Relative import failed: {e1}")
        # Try loading from the same directory context
        here = os.path.dirname(os.path.abspath(__file__))
        yp = os.path.join(here, "youtube_uploader.py")
        if os.path.isfile(yp):
            print(f"[SHORTS] Loading uploader from {yp}")
            import importlib.util
            spec = importlib.util.spec_from_file_location("youtube_uploader", yp)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)  # type: ignore
            return getattr(mod, "upload_video")
        print(f"[SHORTS] ERROR: uploader import error: {e1}")
        raise

def generate_sample_video(output_file):
    """Temporary video generation for testing."""
    import subprocess
    print("[SHORTS] Generating fallback sample video...")
    try:
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=blue:s=1280x720:d=5",
            "-vf", "drawtext=text='Sample Video':fontcolor=white:fontsize=64:x=(w-tw)/2:y=(h-th)/2",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", output_file
        ], check=True)
        print(f"[SHORTS] Sample video generated: {output_file}")
    except Exception as e:
        print(f"[SHORTS] ERROR: Failed to generate sample video: {type(e).__name__}: {e}")

def main():
    print("[SHORTS] daily pipeline start")

    render_output_path = "out/video.mp4"

    # Ensure the output directory exists
    os.makedirs("out", exist_ok=True)

    if not os.path.isfile(render_output_path):
        print(f"[SHORTS] ERROR: Rendered video not found at {render_output_path}")

        # Debugging information
        print("[SHORTS] Directory contents before error:")
        out_dir_contents = os.listdir("out")
        if not out_dir_contents:
            print("  [SHORTS] 'out/' directory is empty.")
        else:
            print("  [SHORTS] Files in 'out/' directory:")
            print("\n".join(out_dir_contents))
        
        # Generate a sample fallback video for debugging
        generate_sample_video(render_output_path)

        if not os.path.isfile(render_output_path):
            raise FileNotFoundError(f"Rendered video still not found after fallback: {render_output_path}")

    print(f"[SHORTS] Found video file: {render_output_path}")
    
    upload_video = _load_uploader()

    title = "오늘의 쇼츠 (자동 생성)"
    description = "테스트 업로드 - 자동 생성된 영상입니다."
    privacy = os.getenv("YOUTUBE_PRIVACY", "unlisted")

    print(f"[SHORTS] Uploading to YouTube (privacy: {privacy})...")
    
    try:
        video_id = upload_video(file_path=render_output_path, title=title, description=description, privacy=privacy)
        if not video_id:
            print("[SHORTS] ERROR: YouTube upload did not return a video ID")
            save_upload_status("failed", "No video ID returned")
            increment_failure_counter()
            print("[SHORTS] Video file available for download as artifact")
            return

        save_video_id(video_id)
        save_upload_status("success")
        print(f"[SHORTS] Uploaded video_id: {video_id}")
        print("[SHORTS] daily pipeline done")
        
    except Exception as upload_error:
        error_type = type(upload_error).__name__
        error_msg = str(upload_error)
        
        print(f"[SHORTS] ERROR: YouTube upload failed: {error_type}: {error_msg}")
        
        if "uploadLimitExceeded" in error_msg or "quotaExceeded" in error_msg:
            failure_count = increment_failure_counter()
            print(f"[SHORTS] YouTube upload limit exceeded (occurrence #{failure_count})")
            print("[SHORTS] Video file will be available for download as GitHub Actions artifact")
            save_upload_status("failed_quota", f"{error_type}: {error_msg}")
        else:
            print("[SHORTS] Unexpected upload error")
            save_upload_status("failed_error", f"{error_type}: {error_msg}")
        
        # Allow workflow to continue to upload artifact
        print("[SHORTS] Pipeline continuing despite upload failure - video available as artifact")

if __name__ == "__main__":
    try:
        main()
        sys.exit(0)
    except Exception as e:
        print(f"[SHORTS] FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)
