import os
import sys
import requests
import traceback

def save_video_status(status: str, error_msg: str = ""):
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/video_status.txt", "w", encoding="utf-8") as f:
        f.write(f"{status}\n")
        if error_msg:
            f.write(f"Error: {error_msg}\n")

def generate_video_with_runway(api_key: str, output_file: str, description: str):
    try:
        print("[SHORTS] Attempting video generation with RunwayML...")
        if not api_key:
            print("[SHORTS] RunwayML API key missing!")
            return False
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
        response.raise_for_status()
        video_url = response.json().get("video_url")
        if not video_url:
            print("[SHORTS] RunwayML api 응답에 video_url이 없음")
            return False
        video_data = requests.get(video_url)
        video_data.raise_for_status()
        with open(output_file, "wb") as f:
            f.write(video_data.content)
        print("[SHORTS] RunwayML 비디오 생성 성공!")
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
            print("[SHORTS] KrillAI API키 또는 Secret키 누락!")
            return False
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
            print("[SHORTS] KrillAI api 응답에 video_url이 없음")
            return False
        video_data = requests.get(video_url)
        video_data.raise_for_status()
        with open(output_file, "wb") as f:
            f.write(video_data.content)
        print("[SHORTS] KrillAI 비디오 생성 성공!")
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

def main():
    print("[SHORTS] Daily pipeline start")
    out_dir = "out"
    os.makedirs(out_dir, exist_ok=True)
    output_file = os.path.join(out_dir, "video.mp4")
    description = os.getenv("VIDEO_DESCRIPTION", "AI generated video by shorts.run_daily.py")

    api_keys = {
        "RUNWAY_API_KEY": os.getenv("RUNWAY_API_KEY"),
        "KLINGAI_ACCESS_KEY": os.getenv("KLINGAI_ACCESS_KEY"),
        "KLINGAI_SECRET_KEY": os.getenv("KLINGAI_SECRET_KEY"),
        "HUGGINGFACE_API_TOKEN": os.getenv("HUGGINGFACE_API_TOKEN"),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
    }

    # 툴 목록(각 함수 호출 부분을 확실히 일치시킴)
    tools = [
        ("RunwayML", generate_video_with_runway, [api_keys["RUNWAY_API_KEY"]]),
        ("KrillAI", generate_video_with_krillai, [api_keys["KLINGAI_ACCESS_KEY"], api_keys["KLINGAI_SECRET_KEY"]]),
        ("HuggingFace", generate_video_with_huggingface, [api_keys["HUGGINGFACE_API_TOKEN"]]),
        ("OpenAI", generate_video_with_openai, [api_keys["OPENAI_API_KEY"]]),
    ]

    succeeded = False
    for tool_name, tool_func, args in tools:
        print(f"[SHORTS] Trying tool: {tool_name}")
        try:
            ok = tool_func(*args, output_file, description)
        except Exception as e:
            print(f"[SHORTS] {tool_name} exception: {type(e).__name__}: {e}")
            ok = False
        if ok:
            print(f"[SHORTS] {tool_name} succeeded in generating video.")
            save_video_status("success")
            succeeded = True
            break

    if not succeeded:
        print("[SHORTS] ERROR: All video generation tools failed.")
        save_video_status("failed", "All video generation tools failed.")
        sys.exit(1)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[SHORTS] FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        sys.exit(1)
