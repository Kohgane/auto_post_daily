import os
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

VIDEO_ID = os.getenv("VIDEO_ID")


def youtube_client():
    creds = Credentials(
        token=None,
        refresh_token=os.getenv("YOUTUBE_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.getenv("YOUTUBE_CLIENT_ID"),
        client_secret=os.getenv("YOUTUBE_CLIENT_SECRET"),
        scopes=["https://www.googleapis.com/auth/youtube.readonly"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def get_status(youtube, vid):
    resp = youtube.videos().list(part="status,processingDetails", id=vid).execute()
    items = resp.get("items", [])
    if not items:
        return None
    item = items[0]
    status = item.get("status", {})
    proc = item.get("processingDetails", {})
    return {
        "privacyStatus": status.get("privacyStatus"),
        "uploadStatus": status.get("uploadStatus"),
        "processingStatus": proc.get("processingStatus"),
    }


def main():
    privacy = ""
    upload = ""
    processing = ""

    if VIDEO_ID:
        yt = youtube_client()
        st = get_status(yt, VIDEO_ID) or {}
        privacy = st.get("privacyStatus", "") or ""
        upload = st.get("uploadStatus", "") or ""
        processing = st.get("processingStatus", "") or ""

    print(f"privacy_status={privacy}")
    print(f"upload_status={upload}")
    print(f"processing_status={processing}")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"privacy_status={privacy}\n")
        f.write(f"upload_status={upload}\n")
        f.write(f"processing_status={processing}\n")


if __name__ == "__main__":
    main()
