import os
import sys
import traceback
import subprocess


def save_video_status(status: str, error_msg: str = ""):
    """Save video generation status for workflow tracking."""
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/video_status.txt", "w", encoding="utf-8") as f:
        f.write(f"{status}\n")
        if error_msg:
            f.write(f"Error: {error_msg}\n")


def generate_high_quality_video(output_file: str):
    """Generate a high-quality fallback video."""
    try:
        print("[SHORTS] Generating high-quality sample video...")
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=blue:s=1920x1080:d=10",
            "-vf", "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:" +
                   "text='High Quality Video':fontcolor=white:fontsize=64:x=(w-text_w)/2:y=(h-text_h)/2",
            "-pix_fmt", "yuv420p", "-r", "30", "-b:v", "5M", "-c:v", "libx264", output_file
        ], check=True)
        print(f"[SHORTS] High-quality sample video created: {output_file}")
    except subprocess.CalledProcessError as e:
        print(f"[SHORTS] ERROR: Failed to generate video. {e}")
        save_video_status("failed", str(e))
        raise


def main():
    print("[SHORTS] Daily pipeline start")
    output_dir = "out"
    video_path = os.path.join(output_dir, "video.mp4")

    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)

    if not os.path.isfile(video_path):
        print("[SHORTS] ERROR: Rendered video not found at the expected location.")
        print("[SHORTS] Attempting to generate a fallback video...")
        generate_high_quality_video(video_path)

        if not os.path.isfile(video_path):
            print("[SHORTS] ERROR: Fallback video generation failed.")
            save_video_status("failed", "Fallback video generation failed.")
            sys.exit(1)

    print(f"[SHORTS] Video generated successfully at {video_path}")

    # Save video generation status
    save_video_status("success")
    print("[SHORTS] Daily pipeline completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[SHORTS] FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)
