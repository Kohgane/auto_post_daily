import os
import random

from googleapiclient.discovery import build


def pick_from_playlist():
    api_key = os.environ.get("YOUTUBE_API_KEY")
    playlist_id = os.environ.get("YOUTUBE_PLAYLIST_ID")
    if not api_key or not playlist_id:
        return None
    yt = build("youtube", "v3", developerKey=api_key)
    req = yt.playlistItems().list(part="snippet,contentDetails",
                                  playlistId=playlist_id, maxResults=50)
    res = req.execute()
    items = res.get("items", [])
    if not items:
        return None
    return random.choice(items)
