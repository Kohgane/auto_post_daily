import sys
from pathlib import Path
import os
import requests
import traceback


def generate_video_with_runway(api_key: str, output_file: str, description: str):
    try:
        print("[SHORTS] Attempting video generation with RunwayML...")
        if not api_key:
            raise ValueError("RunwayML API key is missing.")
        # API 호출
        response = requests.post(
            "https://api.runwayml.com/v1/models/video-generator/run",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "text_prompt": description,
                "aspect_ratio": "16:9",
                "duration": 10,
                "fps": 30,
            },
        )
        response.raise_for_status()  # Raises 401, 403, 5xx errors if any
        
        # 비디오 다운로드
        video_url = response.json().get("video_url")
        if not video_url:
            raise ValueError("RunwayML API did not return a valid video URL.")
        video_data = requests.get(video_url)
        with open(output_file, "wb") as f:
            f.write(video_data.content)
        print("[SHORTS] RunwayML video generation succeeded!")
        return True

    except requests.exceptions.HTTPError as e:
        print(f"[SHORTS] RunwayML API returned error: {e}")
    except Exception as e:
        print(f"[SHORTS] RunwayML failed: {type(e).__name__}, {e}")
    return False


def generate_video_with_krillai(api_key: str, secret_key: str, output_file: str, description: str):
    try:
        print("[SHORTS] Attempting video generation with KrillAI...")
        if not api_key or not secret_key:
            raise ValueError("KrillAI API or Secret key is missing.")
        response = requests.post(
            "https://api.kling.ai/v1/video-generation",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "prompt": description,
                "aspect_ratio": "16:9",
                "duration": 10,
                "fps": 30,
            },
        )
        response.raise_for_status()
        video_url = response.json().get("result", {}).get("video_url")
        if not video_url:
            raise ValueError("KrillAI API did not return a valid video URL.")

        video_data = requests.get(video_url)
        with open(output_file, "wb") as f:
            f.write(video_data.content)
        print("[SHORTS] KrillAI video generation succeeded!")
        return True

    except requests.exceptions.ConnectionError as e:
        print(f"[SHORTS] KrillAI connection error: {e}")
    except Exception as e:
        print(f"[SHORTS] KrillAI failed: {type(e).__name__}, {e}")
    return False


def generate_video_with_huggingface(api_key: str, output_file: str, description: str):
    print("[SHORTS] HuggingFace video generation is not yet implemented.")
    return False


def generate_video_with_openai(api_key: str, output_file: str, description: str):
    print("[SHORTS] OpenAI video generation is not yet implemented.")
    return False


def generate_video(api_keys: dict, output_file: str, description: str):
    """Attempt video generation with various tools."""
    tools = [
        ("RunwayML", generate_video_with_runway, [api_keys["RUNWAY_API_KEY"]]),
        ("KrillAI", generate_video_with_krillai, [api_keys["KLINGAI_ACCESS_KEY"], api_keys["KLINGAI_SECRET_KEY"]]),
        ("HuggingFace", generate_video_with_huggingface, [api_keys["HUGGINGFACE_API_TOKEN"]]),
        ("OpenAI", generate_video_with_openai, [api_keys["OPENAI_API_KEY"]]),
    ]

    for tool_name, tool_func, args in tools:
        print(f"[SHORTS] Trying tool: {tool_name}")
        success = tool_func(*args, output_file, description)
        if success:
            print(f"[SHORTS] {tool_name} succeeded in generating video.")
            return True
    print("[SHORTS] ERROR: All video generation tools failed.")
    return False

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
