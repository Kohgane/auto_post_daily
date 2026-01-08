import os
import sys
import traceback
import requests
from pathlib import Path


def save_video_status(status: str, error_msg: str = ""):
    """Save video generation status for workflow tracking."""
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/video_status.txt", "w", encoding="utf-8") as f:
        f.write(f"{status}\n")
        if error_msg:
            f.write(f"Error: {error_msg}\n")


def generate_ai_video(api_key: str, output_file: str, description: str):
    """Generate a video using an AI-powered video generator."""
    try:
        print("[SHORTS] Generating AI video through external API...")

        # Example - RunwayML API payload
        payload = {
            "text_prompt": description,
            "aspect_ratio": "16:9",
            "duration": 10,  # 10 seconds
            "fps": 30
        }

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        response = requests.post(
            "https://api.runwayml.com/v1/models/video-generator/run",  # Replace with actual endpoint
            json=payload,
            headers=headers,
        )

        response.raise_for_status()

        # Save the generated video
        video_url = response.json().get("video_url")
        if not video_url:
            raise ValueError("Video URL not found in API response.")

        print("[SHORTS] Downloading video from AI tool...")
        video_data = requests.get(video_url)
        video_data.raise_for_status()

        with open(output_file, "wb") as video_file:
            video_file.write(video_data.content)

        print(f"[SHORTS] AI video successfully saved: {output_file}")

    except Exception as e:
        print(f"[SHORTS] ERROR: Failed to generate video using AI tool. {type(e).__name__}: {e}")
        save_video_status("failed", f"AI Generation Failure: {type(e).__name__}: {e}")
        raise


def main():
    print("[SHORTS] Daily pipeline start")
    output_dir = "out"
    video_path = os.path.join(output_dir, "video.mp4")

    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)

    ai_api_key = os.getenv("AI_API_KEY", "")
    if not ai_api_key:
        print("[SHORTS] ERROR: AI_API_KEY is not set in the environment variables.")
        save_video_status("failed", "Missing AI_API_KEY")
        sys.exit(1)

    try:
        # Video Description Example
        description = os.getenv("VIDEO_DESCRIPTION", "이 비디오는 일일 자동화를 위한 예제 텍스트 영상입니다.")
        print(f"[SHORTS] Generating video with description: '{description}'")

        # Use AI API to generate a video
        generate_ai_video(api_key=ai_api_key, output_file=video_path, description=description)

        # If successful
        save_video_status("success")
        print("[SHORTS] Daily pipeline completed successfully.")

    except Exception as e:
        print(f"[SHORTS] FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
