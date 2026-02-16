import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def _require_env(name: str) -> str:
    v = os.getenv(name)
    if not v:
        print(f"[YOUTUBE] ERROR: Missing environment variable: {name}")
        raise RuntimeError(f"Missing environment variable: {name}")
    return v


def _youtube_upload_client():
    print("[YOUTUBE] Initializing YouTube client...")
    client_id = _require_env("YOUTUBE_CLIENT_ID")
    client_secret = _require_env("YOUTUBE_CLIENT_SECRET")
    refresh_token = _require_env("YOUTUBE_REFRESH_TOKEN")

    try:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=["https://www.googleapis.com/auth/youtube.upload"],
        )
        creds.refresh(Request())
        print("[YOUTUBE] Credentials refreshed successfully")
        return build("youtube", "v3", credentials=creds, cache_discovery=False)
    except Exception as e:
        print(
            f"[YOUTUBE] ERROR: Failed to initialize client: {type(e).__name__}: {e}")
        raise


def upload_video(file_path: str, title: str, description: str, privacy: str = "unlisted") -> str:
    if not os.path.isfile(file_path):
        print(f"[YOUTUBE] ERROR: Upload file not found: {file_path}")
        raise FileNotFoundError(f"Upload file not found: {file_path}")

    print(f"[YOUTUBE] Uploading video: {file_path}")
    print(f"[YOUTUBE] Title: {title}")
    print(f"[YOUTUBE] Privacy: {privacy}")

    try:
        youtube = _youtube_upload_client()
        body = {
            "snippet": {"title": title, "description": description, "categoryId": "22"},
            "status": {"privacyStatus": privacy},
        }
        media = MediaFileUpload(file_path, chunksize=-1, resumable=True)
        request = youtube.videos().insert(
            part="snippet,status", body=body, media_body=media)
        print("[YOUTUBE] Starting upload...")
        response = request.execute()
        video_id = response.get("id")
        if not video_id:
            print(
                f"[YOUTUBE] ERROR: Upload response did not contain video ID. Response: {response}")
            raise RuntimeError("YouTube upload did not return a video ID")
        print(f"[YOUTUBE] Upload successful, video_id: {video_id}")
        return video_id
    except Exception as e:
        error_type = type(e).__name__
        error_msg = str(e)
        print(f"[YOUTUBE] ERROR: Upload failed: {error_type}: {e}")

        # Log additional details for common errors
        if "uploadLimitExceeded" in error_msg:
            print("[YOUTUBE] ERROR DETAIL: Daily upload quota exceeded.")
            print(
                "[YOUTUBE] SOLUTION: Video will be saved as artifact for manual download.")
        elif "quotaExceeded" in error_msg:
            print("[YOUTUBE] ERROR DETAIL: API quota exceeded.")
            print(
                "[YOUTUBE] SOLUTION: Video will be saved as artifact for manual download.")
        elif "forbidden" in error_msg.lower():
            print("[YOUTUBE] ERROR DETAIL: Access forbidden - check credentials.")
        elif "invalid" in error_msg.lower():
            print(
                "[YOUTUBE] ERROR DETAIL: Invalid request - check video format or metadata.")

        raise
