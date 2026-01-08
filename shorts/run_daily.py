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


def validate_api_key(env_key: str):
    """Check if the required API key is set."""
    api_key = os.getenv(env_key)
    if not api_key:
        print(f"[SHORTS] WARNING: Required environment variable '{env_key}' is not set.")
    return api_key


def generate_video_with_runway(api_key: str, output_file: str, description: str):
    """Generate video using Runway API."""
    try:
        url = "https://api.runwayml.com/v1/models/video-generator/run"
        payload = {
            "text_prompt": description,
            "aspect_ratio": "16:9",
            "duration": 10,
            "fps": 30
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        print("[SHORTS] Attempting video generation with RunwayML...")
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()

        # Download video
        video_url = response.json().get("video_url")
        if not video_url:
            raise ValueError("No video URL found in RunwayML API response.")

        video_data = requests.get(video_url)
        video_data.raise_for_status()
        with open(output_file, "wb") as f:
            f.write(video_data.content)

        print("[SHORTS] Video successfully generated with RunwayML!")
        return True
    except Exception as e:
        print(f"[SHORTS] RunwayML video generation failed: {type(e).__name__}: {e}")
        return False


def generate_video_with_klingai(api_key: str, secret_key: str, output_file: str, description: str):
    """Generate video using KrillAI (KLINGAI)."""
    try:
        url = "https://api.kling.ai/v1/video-generation"
        payload = {
            "prompt": description,
            "aspect_ratio": "16:9",
            "duration": 10,  # seconds
            "fps": 30
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        print("[SHORTS] Attempting video generation with KrillAI...")
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()

        # Download video
        video_url = response.json().get("result").get("video_url")
        if not video_url:
            raise ValueError("No video URL found in KrillAI API response.")

        video_data = requests.get(video_url)
        video_data.raise_for_status()
        with open(output_file, "wb") as f:
            f.write(video_data.content)

        print("[SHORTS] Video successfully generated with KrillAI!")
        return True
    except Exception as e:
        print(f"[SHORTS] KrillAI video generation failed: {type(e).__name__}: {e}")
        return False


def generate_video_with_huggingface(api_key: str, output_file: str, description: str):
    """Generate video using HuggingFace (stub implementation)."""
    print("[SHORTS] HuggingFace video generation is not implemented.")
    return False


def generate_video_with_openai(api_key: str, output_file: str, description: str):
    """Generate video using OpenAI."""
    print("[SHORTS] OpenAI video generation is not implemented.")
    return False


def main():
    print("[SHORTS] Daily pipeline start")

    output_dir = "out"
    output_file = os.path.join(output_dir, "video.mp4")
    os.makedirs(output_dir, exist_ok=True)

    description = os.getenv("VIDEO_DESCRIPTION", "AI-generated video using multiple fallback tools.")

    ai_tools = [
        {
            "name": "RunwayML",
            "validate_keys": ["RUNWAY_API_KEY"],
            "generate_func": generate_video_with_runway,
        },
        {
            "name": "KrillAI",
            "validate_keys": ["KLINGAI_ACCESS_KEY", "KLINGAI_SECRET_KEY"],
            "generate_func": generate_video_with_klingai,
        },
        {
            "name": "HuggingFace",
            "validate_keys": ["HUGGINGFACE_API_TOKEN"],
            "generate_func": generate_video_with_huggingface,
        },
        {
            "name": "OpenAI",
            "validate_keys": ["OPENAI_API_KEY"],
            "generate_func": generate_video_with_openai,
        },
    ]

    for tool in ai_tools:
        print(f"[SHORTS] Trying tool: {tool['name']}")

        # Validate environment variables for this tool
        api_keys = [validate_api_key(key) for key in tool["validate_keys"]]
        if not all(api_keys):
            print(f"[SHORTS] Skipping {tool['name']} due to missing API keys.")
            continue

        # Call the tool's generate function
        success = tool["generate_func"](*api_keys, output_file, description)
        if success:
            print(f"[SHORTS] Video successfully generated with {tool['name']}.")
            save_video_status("success")
            return

    # If all tools failed
    print("[SHORTS] ERROR: All video generation tools failed.")
    save_video_status("failed", "All tools failed.")
    sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[SHORTS] FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)
